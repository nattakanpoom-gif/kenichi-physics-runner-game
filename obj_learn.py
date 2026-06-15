import pygame
import random
import math
from pygame.math import Vector2 as PgVector
import time


class World:
    def __init__(self, size, dt, gravity_acc):
        self.size = size
        self.dt = dt
        self.gravity_acc = PgVector(gravity_acc)


class CircleDrawer:
    def __init__(self, color, width):
        self.color = pygame.Color(color)
        self.width = width

    def __call__(self, screen, center, radius):
        pygame.draw.circle(screen, self.color, center, radius, self.width)


class RectDrawer:
    def __init__(self, color, width):
        self.color = pygame.Color(color)
        self.width = width

    def __call__(self, screen, center, size):
        topleft = (center[0] - size[0] / 2, center[1] - size[1] / 2)
        rect = pygame.Rect(topleft, size)
        pygame.draw.rect(screen, self.color, rect, self.width)


def compute_gravity_force(mass, gravity_acc):
    return mass * gravity_acc


def compute_viscous_damping_force(viscous_damping, vel):
    return -viscous_damping * vel


def integrate_symplectic(pos, vel, force, mass, dt):
    vel_new = vel + force / mass * dt
    pos_new = pos + vel_new * dt
    return pos_new, vel_new

def compute_impact_force_between_points(p1, p2, dt):
    if (p1.pos - p2.pos).magnitude() > p1.radius + p2.radius:
        return None
    if p1.pos == p2.pos:
        return None
    normal = (p2.pos - p1.pos).normalize()
    v1 = p1.vel.dot(normal)
    v2 = p2.vel.dot(normal)
    if v1 < v2:
        return None
    e = p1.restitution * p2.restitution
    m1, m2 = p1.mass, p2.mass
    f1 = normal * (-(e + 1) * v1 + (e + 1) * v2) / (1/m1 + 1/m2) / dt
    return f1

class PointMass:
    def __init__(self, pos, vel, world, radius=10.0, mass=10.0,
                 viscous_damping=0.01, restitution=0.95, drawer=None):
        self.is_alive = True
        self.world = world
        self.drawer = drawer or CircleDrawer("blue", 1)

        self.pos = PgVector(pos)
        self.vel = PgVector(vel)
        self.radius = radius
        self.mass = mass
        self.viscous_damping = viscous_damping
        self.restitution = restitution

        self.total_force = PgVector((0, 0))
        self.message_list = []

    def update(self):
        self.generate_force()
        self.move()
        self.total_force = PgVector((0, 0))
        self.message_list.clear()

    def draw(self, screen):
        self.drawer(screen, self.pos, self.radius)

    def receive_force(self, force):
        self.total_force += PgVector(force)

    def receive_message(self, msg):
        self.message_list.append(msg)

    def generate_force(self):
        force_g = compute_gravity_force(self.mass, self.world.gravity_acc)
        force_v = compute_viscous_damping_force(self.viscous_damping, self.vel)
        self.receive_force(force_g + force_v)

    def move(self):
        self.pos, self.vel = \
            integrate_symplectic(self.pos, self.vel, self.total_force, self.mass, self.world.dt)

        for msg in self.message_list:
            if msg["type"] == "floor_hit" and self.vel.y > 0:
                self.pos.y = msg["y"] - self.radius


class FixedPointMass(PointMass):
    def __init__(self, pos, vel, world, radius=10.0, mass=10.0,
                 viscous_damping=0.01, restitution=0.95, drawer=None):
        super().__init__(pos, vel, world, radius, mass,
                         viscous_damping, restitution, drawer)
        self.vel, self.mass = PgVector((0, 0)), 1e9

    def move(self):
        pass


class Player(PointMass):
    def __init__(self, pos, vel, world, *args, **kwargs):
        super().__init__(pos, vel, world, *args, **kwargs)
        self.init_vel_x = vel[0]
        self.acceleration = 20
        self.dead = False
        self.dead_time = 0

        self.image_normal = pygame.image.load("player_jump.png").convert_alpha()
        self.current_image = self.image_normal

        self.jump_time = None

        self.drawer = CircleDrawer("white", 2)

    def jump(self):
        self.vel.y -= 400

    def move(self):
        # Bounces at edges
        screen_width = self.world.size[0]
        if self.pos.x - self.radius <= 0:
            self.pos.x = PgVector((0, 0)).x + self.radius
            self.init_vel_x *= -1
            self.vel.x *= -1
            
        elif self.pos.x + self.radius >= screen_width:
            #self.pos.x -= self.radius*((self.vel.x > 0) - (self.vel.x < 0))
            self.pos.x = PgVector((screen_width, 0)).x - self.radius
            self.init_vel_x *= -1
            self.vel.x *= -1
        super().move()

    def draw(self, screen):
        # First draw the circle (outline)
        self.drawer(screen, self.pos, self.radius)

        # Then draw the image at the center
        image_scaled = pygame.transform.scale(self.current_image, ((self.radius * 1.5), (self.radius * 1.5)))
        rect = image_scaled.get_rect(center=self.pos)
        screen.blit(image_scaled, rect)

    def update(self):

        if self.dead and time.time() - self.dead_time >= 2:
            self.dead = False
            self.drawer = CircleDrawer("white", 1)

        if abs(self.vel.x - self.init_vel_x) > 1.1:
            direction = 1 if self.init_vel_x > self.vel.x else -1
            self.vel.x += direction * self.acceleration

        self.generate_force()
        self.move()
        self.total_force = PgVector((0, 0))
        self.message_list.clear()

    def mark_dead(self):
        self.dead = True
        self.dead_time = time.time()
        self.drawer = CircleDrawer("red", 1)


class Obstacle(FixedPointMass):
    def __init__(self, pos, world, pattern_type):
        super().__init__(pos, (0, 0), world, radius=20, drawer=CircleDrawer("orange", 0))
        self.color_list = ["orange", "blue", "green", "yellow", "brown"]
        self.pattern_type = pattern_type
        self.base_pos = PgVector(pos)
        self.random_velocity = random.uniform(50, 100)
        self.elapsed_time = 0
        self.drawer = CircleDrawer(self.color_list[self.pattern_type], 0)

    def update(self):
        self.elapsed_time += self.world.dt
        self.pattern_move()
        super().update()

    def pattern_move(self):
        t = self.elapsed_time
        if self.pattern_type == 0:  # Up and down
            self.pos.y = self.base_pos.y + 100 * math.sin(t * self.random_velocity / 10)
        if self.pattern_type == 1:  # Left and right
            self.pos.x = self.base_pos.x + 100 * math.sin(t * self.random_velocity / 10)
        elif self.pattern_type == 2:  # small Circle
            radius = 50
            speed = 2
            self.pos.x = self.base_pos.x + radius * math.cos(t*speed)
            self.pos.y = self.base_pos.y + radius * math.sin(t*speed)
        elif self.pattern_type == 3:  # Square
            size = 150
            speed = 100
            t = (self.elapsed_time * speed) % (size * 4)
            if t < size:
                self.pos.x = self.base_pos.x + t
                self.pos.y = self.base_pos.y
            elif t < size*2:
                self.pos.x = self.base_pos.x + size
                self.pos.y = self.base_pos.y + (t - size)
            elif t < size*3:
                self.pos.x = self.base_pos.x + size - (t - size*2)
                self.pos.y = self.base_pos.y + size
            else:
                self.pos.x = self.base_pos.x
                self.pos.y = self.base_pos.y + size - (t - size*3)
        elif self.pattern_type == 4:  # Big Circle
            radius = 200
            self.pos.x = self.base_pos.x + radius * math.cos(t)
            self.pos.y = self.base_pos.y + radius * math.sin(t)

class CollisionResolver:
    def __init__(self, world, actor_list, player, font=None, size=100, color="red"):
        self.is_alive = True
        self.world = world
        self.actor_list = actor_list
        self.player = player
        self.counter = 0
        self.font = font
        self.size = size
        self.health = 10
        self.color = pygame.Color(color)

    def update(self):
        self.generate_force()

    def draw(self, screen):
        antialias = True
        font = pygame.font.Font(self.font, self.size)
        text_image = font.render( "HP " + str(self.health- self.counter), antialias, self.color)
        rect = text_image.get_rect(topright=(self.world.size[0] - self.health, self.health))
        screen.blit(text_image, rect)

    def generate_force(self):
        plist = [a for a in self.actor_list if isinstance(a, (Obstacle, Player))]
        n = len(plist)
        for i in range(n-1):
            p1, p2 = plist[0], plist[i+1]
            f1 = compute_impact_force_between_points(p1, p2, self.world.dt)
            if f1 is None or self.player.dead:
                continue
            p1.receive_force(f1)
            p2.receive_force(-f1)
            self.counter += 1
            self.player.mark_dead()
                


class Boundary:
    def __init__(self, normal, point_included, world, actor_list,
                 target_condition=None, drawer=None):
        self.is_alive = True
        self.world = world
        self.drawer = drawer or (lambda surface: None)

        self.normal = PgVector(normal).normalize()
        self.point_included = PgVector(point_included)
        self.actor_list = actor_list
        if target_condition is None:
            self.target_condition = lambda a: isinstance(a, Player)
        else:
            self.target_condition = target_condition

    def update(self):
        self.generate_force()

    def draw(self, surface):
        self.drawer(surface)

    def is_floor(self):
        return self.normal == PgVector((0, 1))

    def generate_force(self):
        plist = [a for a in self.actor_list if self.target_condition(a)]
        for p in plist:
            invasion = self.normal.dot(p.pos - self.point_included)
            if invasion + p.radius > 0 and self.normal.dot(p.vel) > 0:
                e = p.restitution
                v = self.normal.dot(p.vel)
                m = p.mass
                f = self.normal * (-(e + 1) * v) * m / self.world.dt
                p.receive_force(f)
                if self.is_floor():
                    p.receive_message({"type": "floor_hit", "y": self.point_included.y})
